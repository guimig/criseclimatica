# C05 — equivalência observacional (02/12/2026)

## Primeira entrega

- Coorte descritiva apenas de observações locais das quatro estações cadastradas, com peso unitário. Unidades, valores, referência temporal e duração nominal são verificados antes da agregação.
- Tolerância inicial entre finais de janela: chuva 1 h, vento/rajada e indicadores do pluviômetro IFC: 10 min; chuva 24 h: 30 min; temperatura, umidade e pressão: 15 min. São parâmetros operacionais descritivos, não validação científica de equivalência instrumental ou norma institucional.
- Primeiro seleciona a observação elegível mais recente por estação; conflito nesse instante exclui a estação, sem substituição retrospectiva silenciosa. Só depois ancora a janela temporal, de modo que uma estação conflitante não esconda as outras.
- Metadados: referência, diferença temporal real e máxima, motivos/contagens de exclusão, métodos, incerteza do intervalo, representatividade não estabelecida. Contador aproximado mantém sua incerteza e inelegibilidade para limiar institucional.
- Sinais individuais, histórico original, níveis e avisos não são alterados por esta agregação. A média e mediana são de pontos, não estimativa municipal de área. Zero observado válido é preservado.
- Não se pressupõe equivalência entre rajadas METAR regionais e IFC, nem calibração de sensores por mera proximidade temporal. Metadados de exposição, resolução do vento e georreferenciamento dependem da confirmação das fontes. A interface poderá explicitar os novos metadados no C09.

## Retomada

Confirmar CI, integrar e verificar primeira publicação. Depois C06: guardar amostras compactas de previsões feitas antes do instante-alvo, com antecedência de captura separada de emissão do modelo; parear observações válidas sem interpolar chuva nem atribuir desempenho onde não haja amostra. C04 corre em PR separado. Reversão: revert deste commit, sem alterar história ou fontes.
