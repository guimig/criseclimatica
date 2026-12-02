# C06.1 — viabilidade de observações de chuva em janelas exatas

## Evidência de C10

[Publicação 46926822468](https://github.com/guimig/criseclimatica/actions/runs/46926822468), 02/12/2026 às 13h38m13s BRT, aprovou build, deploy e digest dos três produtos públicos na primeira tentativa. O artefato 15632675386 tem 51 JSON, 7.754.037 bytes, zero identidades divergentes. 9 capturas, 54 grupos pendentes, nenhum par amadurecido. Os seis grupos observacionais têm 0/28 alvos compatíveis; chuva: 307 registros por estação; temperatura: nenhum registro local CEMADEN elegível. 

A sondagem retornou acumulados históricos oficiais:
| Alvo UTC | Rainha | Porto Grande | Centro |
|---|---:|---:|---:|
| 29/11 12Z | 0,0 mm | 0,6 mm | 1,4 mm |
| 02/12 12Z | 0,0 mm | 0,0 mm | 0,0 mm |

A consulta paginada de dados brutos retornou unexpected_status nos dois alvos (resposta não 200). A implementação inicial não registrava o código HTTP numérico dessa condição; portanto não se afirma 204, ausência de dados, falha física ou proibição. O passo informativo saiu com código 1, mas o aceite público passou. Não inserir esses valores em métricas sem confirmação da cobertura.

## Próxima sondagem delimitada

A [documentação oficial Swagger](https://sws.cemaden.gov.br/PED/api/ui/swagger.json) inclui GET /pcds/dados_rede (compatibilidade, CSV, período máximo de um dia, uf obrigatória, municipio IBGE, rede, sensor, inicio/fim). Usar os mesmos dois intervalos de uma hora, município 4201307, uf SC, rede 11, sensor 10; 4 chamadas PED (dois acumulados + duas consultas CSV). Apenas uma execução no push que alterar o script, sem criar agendamento recorrente. Limites e proteção JWT preservados. Registrar código HTTP controlado; não repetir ou mascarar respostas 401/403/429. Se schema CSV desconhecido, informar campos reconhecidos, não copiar cabeçalhos brutos ou inferir semântica. Se escopo foi definido pela requisição e não por coluna, explicitar isso no diagnóstico. Qualificação ausente permanece desconhecida. CSV recebido não significa hora completa, e candidato bruto não é aceito no avaliador. Testes de parâmetros, no-content, esquema, zero e ausência. 

## Encaminhamento

Só após resultado real decidir se viabiliza pareamento prospectivo. Temperatura depende de fonte local com sensor apropriado e qualidade comprovada. Não criar base histórica extensa, não aproximar acumulados de chuva, não mudar risco nem pesos. Reversão: revert do PR, sem alteração do coletor recorrente ou arquivos de estado.

## A01 — recuperação única da sondagem omitida

Publicação real [46933535013](https://github.com/guimig/criseclimatica/actions/runs/46933535013), 14h33 BRT, commit 7937d08: build, deploy, digest 4/4 aprovados. O evento workflow_dispatch fez as duas etapas da sondagem ficarem skipped. Ainda 0/84 coincidências pluviométricas e 0 grupos com pares mínimos; não interpretar como falha da fonte CSV.

Guard temporário no audit, somente primeira tentativa de main após digest aprovado, até 04/12/2026 00Z. Consulta metadados de Actions com permissão actions:read, verifica marcador e eventual push original #88, falha fechada em resposta incompleta ou consulta indisponível. Reserva artefato mínimo de 7 dias ANTES de chamar Cemaden; se falhar upload, não há consulta; reserva consome a tentativa ainda que a consulta falhe. A concorrência existente serializa publicações; reruns não repetem. Sem novo cron, sem dados brutos, sem ampliar credenciais do provedor nem repetir 401/403/429. Mesmos dois alvos, quatro chamadas delimitadas. Depois do prazo, nunca sondar automaticamente. Retirar guard após registrar resultado, ou reverter PR. Produção somente após CI.
