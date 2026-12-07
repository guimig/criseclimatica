# A08b — falha de validação do INMET e diagnóstico de entrega (07/12/2026)

## Evidências

Em 100 execuções recentes da produção (05/12 12h00 BRT a 07/12 10h30 BRT), 96 tiveram sucesso e quatro falharam. A janela nominal sem geração de 06/12 09h30 BRT corresponde a [47649622169](https://github.com/guimig/criseclimatica/actions/runs/47649622169): consulta de avisos INMET indisponível; construção prosseguiu até o orçamento de dados e encerrou com KeyError 'id', sem deploy. A inspeção de scripts/validate_site.py identificou a chamada de retain_valid_notices com as linhas publicadas (location_id), incompatíveis com o catálogo (id). A regressão de build simula essa condição com aviso anterior ainda válido, sem rede. Corrige a validação com o catálogo oficial do projeto e exige identidade município/IBGE, cobertura sem duplicação e reconstrução idêntica da retenção. Não relaxa expiração nem mistura avisos retidos com consulta atual.

As outras três falhas (47673420493, 47606029299, 47595941254) ocorreram **depois de build/deploy bem-sucedidos**, na quarta tentativa de auditoria de latest.json. Os logs antigos não permitem distinguir digest divergente de erro de transporte; não afirmar causa CDN comprovada ou indisponibilidade total. A correção adiciona diagnóstico limitado por tentativa e produto: relógio anterior/posterior, relógios incoerentes, digest diferente na mesma geração, JSON/identidade inválidos, fixture, HTTP, timeout, rede ou resposta inválida. Registra apenas códigos fixos, status HTTP e horário canônico validado. Não registra conteúdo bruto, URLs ou exceções. Preserva exatamente os seis hashes, quatro tentativas, esperas de 5/10/15 s e exigência de todos os produtos na mesma tentativa. Nenhum novo acesso meteorológico. O diagnóstico não converte falha em sucesso.

## Aceite e rollback

CI do head com regressão de fonte indisponível e teste de auditoria (incluindo sigilo e digest mesmo com relógio coincidente). Após merge, CI/push e publicação real auditada; não induzir falha de provedor para homologar produção. Revert isolado do PR se necessário. Não alterar cron, pesos, critérios de risco, fontes, retenção ou Telegram.
