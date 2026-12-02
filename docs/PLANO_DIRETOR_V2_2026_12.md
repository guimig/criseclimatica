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
