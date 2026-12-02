# C04 — Fontes oficiais: acesso, limites e diagnóstico (02/12/2026)

Continuação do [plano diretor](PLANO_DIRETOR_2026_12.md). Não altera o classificador.

## Evidências e limitações

- [CI C02](https://github.com/guimig/criseclimatica/actions/runs/46919749817), 12h53 BRT: Defesa Civil SC indisponível; timeouts em WordPress, RSS e listagem. HEAD do ZIP anual INMET retornou HTTP 200 e Content-Length 81.772.595 bytes. Não prova download integral, extração válida ou atualidade. Epagri GIS acessível (116 referências próximas somadas, não estações únicas nem medições); RSS de avisos sem publicações recentes, RSS de boletins disponível (2).
- [Primeira publicação C01](https://github.com/guimig/criseclimatica/actions/runs/46919355048): INMET chuva horária não configurada, arquivo anual stale, Defesa Civil SC indisponível. Identificada falha inicial sem histórico que poderia repetir download em todos os ciclos.
- [Portal estadual de alertas](https://www.defesacivil.sc.gov.br/alerta/) e [consulta pública IDAP](https://idap.mdr.gov.br/) são referências oficiais. Não foi comprovado endpoint público automatizável com escopo, vigência e contrato verificáveis para IDAP. Não contornar restrições nem usar interface de emissão.
- [Epagri — dados ambientais](https://ciram.epagri.sc.gov.br/index.php/solucoes/laudos-dados/) disponibiliza dados brutos horários dos últimos 24 meses completos. [Agroconnect](https://ciram.epagri.sc.gov.br/agroconnect/) oferece consulta recente; não foi validada API pública documentada de telemetria. Solicitar orientação de acesso antes de integração.
- [INMET estações automáticas](https://portal.inmet.gov.br/servicos/esta%C3%A7%C3%B5es-autom%C3%A1ticas): consulta horária oficial; a integração atual depende do segredo INMET_API_TOKEN. Nenhuma credencial criada ou exposta.

## Alterações

- INMET anual: distinguir tentativa, cache e retentativa adiada; separar falha de download, falha de parse, ausência de estação local e extração bem-sucedida. Aplicar orçamento de retentativa mesmo sem cache anterior. Não aumentar frequência nem armazenar o ZIP no repositório.
- Defesa Civil: preservar estado parcial quando consulta incompleta retorna zero publicações, sem alegar consulta negativa completa. Indicar adiamento por backoff ou tentativa real.
- System health: estados controlados de tentativa, próxima tentativa e resultado do arquivo, relógios originais de publicação estadual/observação atrasada INMET. Sem cópia de mensagens externas de erro; campos opcionais retrocompatíveis.

## Retomada

Confirmar CI, merge e publicação real. A recuperação efetiva estadual depende de conectividade legítima; medições horárias INMET, de credencial; telemetria Epagri, de documentação/autorização técnica. Não tratar essas integrações como recuperadas sem teste real. C05: comparabilidade por janela, método e território. Reversão: revert do commit, sem migração destrutiva.
