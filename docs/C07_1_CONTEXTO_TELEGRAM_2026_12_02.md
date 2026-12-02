# C07.1 — transporte compacto do contexto de notificações

## Diagnóstico e objetivo

C09 publicação 46925265582: dashboard.json 1.520.739 bytes. O Telegram consulta esse documento a cada ciclo de 10 min, mas src/main.py e src/bordering.py consomem apenas risk_classification e bordering_notice_context, além do assessment_history.json separado. O histórico de gráficos domina o tamanho e não é usado pelo bot. Preservar interface, contrato antigo e estado durável; não aumentar retenção.

## Implementação no observatório

Publicar notification_context.json, projeção exata dos dois campos, identidade, tipo e modo sintético. A validação staged exige equivalência integral com o dashboard e flag notification_context_published no latest.json. Auditoria pós-deploy passa a conferir quatro produtos; orçamento 1 MB para o contexto, sem truncagem ou nova coleta. O manifesto permanece pequeno; nenhum histórico é copiado. O contexto não recalcula risco, não corta evidências nem amplia notificações.

## Implantação coordenada

1. Homologar e publicar este PR no observatório; confirmar tamanho real, equivalência e auditoria pública.
2. Só depois integrar o PR independente no Telegram: ler latest.json, usar contexto compacto se anunciado, verificar mesma publicação com assessment_history.json e manifesto; fallback para dashboard somente em publicação que não anuncia a capacidade (rollback legítimo), nunca para ocultar falha de contexto anunciado. O comportamento de notificações, destinatário, cron e cursor não muda.
3. Confirmar ciclo real do robô e economia medida em bytes não compactados. O verificador de contingência do site continua consultando o painel completo; não confundir contexto compacto com entrega do painel web.

Rollback: reverter bot primeiro se necessário; produtor preserva dashboard e histórico. Se reverter produtor após bot, ausência da flag retorna ao contrato anterior, validado pela mesma identidade. Sem envio artificial, sem credenciais novas, sem mudança de risco.
