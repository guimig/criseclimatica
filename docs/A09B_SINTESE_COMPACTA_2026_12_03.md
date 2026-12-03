# A09b — compactação da síntese local (03/12/2026)

Reaplica a intenção do PR #72 sobre a versão atual após #106, sem transportar o código antigo. A classificação consultiva, validade, motivo, cobertura e limitações permanecem visíveis. O painel meteorológico detalhado inicia recolhido e conserva todos os conteúdos; os subpainéis mantêm estado e foco de teclado em repinturas. CSS limitado à página Dados e fontes. Mantém os leitores, contratos de dados e políticas de atualização de A03/A06; não reduz a transferência por si só.

Aceite: CI e Chromium em 320/390/1440 px, altura recolhida, expansão por teclado, conteúdo acessível, preservação de estado no refresh e foco no poll de mesma geração, expiração do risco, sem overflow ou erros JS. Não publicar antes da auditoria do #106 e dos checks do head reconciliado. Revert do PR restaura apresentação anterior; nenhum dado ou regra meteorológica alterado. Após publicação, encerrar #72 como substituído, sem mesclar sua branch. Ref. #91.
