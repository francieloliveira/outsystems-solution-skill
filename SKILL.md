---
name: os-solution
description: Corrige dependências desatualizadas (warnings de dependência) de módulos OutSystems 11 num ambiente de desenvolvimento, via MCP do Service Studio. Faz diagnóstico somente leitura, exige ambiente e escopo aprovados e só então usa refresh de referências e publish na ordem real das dependências. Use quando pedirem "update de referências", "refresh references", "outdated dependencies", "deixar a solução limpa para deploy", "republicar a solução" ou "zerar warnings de dependências do Service Center". Não é deploy, promoção nem correção de outros warnings.
---

# os-solution

## Objetivo e limites

Deixa o **escopo aprovado** sem erros e sem warnings de dependências desatualizadas num
ambiente de desenvolvimento. Não promove para QA/Produção: isso é feito por um
[deployment plan do LifeTime](https://success.outsystems.com/documentation/11/deploying_apps/deployment_plans/).
Não corrige lógica, arquitetura nem warnings de performance/segurança.

**Ambiente:** leia o `environment` retornado pelo `searchApps` e fixe-o para a execução.
Se houver mais de um ambiente aberto (`ENVIRONMENT_REQUIRED`), pergunte qual e passe o mesmo
`environment` nas chamadas seguintes. Só prossiga em ambiente de desenvolvimento
explicitamente confirmado; se for QA/Produção ou não for possível provar qual é, pare.

**Escopo:** o nome do projeto ou da solução é ponto de partida, não filtro de completude.
Não use o filtro de nome como definição do escopo: há módulos Foundation/Sandbox sem esse
prefixo no nome. A fonte de verdade é a lista de aplicações/módulos da solução confirmada
pelo usuário.

## 1. Contrato e autorização

- Siga o contrato vivo do servidor MCP do Service Studio. Se a skill
  `servicestudio-mcp-oml` estiver disponível, carregue-a antes. Se a descrição da
  ferramenta divergir da skill, vale a descrição do servidor.
- Antes de pedir o token, avise que a aprovação aparece no Service Studio. Chame
  `createSessionToken` **uma vez por sessão do agente**. Reutilize o token após
  reconexão; nunca peça um segundo token por timeout, token inválido ou reconnect. Se o
  servidor rejeitar o token, pare e mostre o erro. Nunca grave o token em arquivo,
  relatório ou histórico.
- Na primeira ferramenta de escrita, avise que é Beta Feature e inclua o link
  https://www.outsystems.com/legal/beta-features-agreement.
- Só use `omlRefreshReferences` e `omlPublish` como escritas. Não use
  `applyModelApiCode`, `startOmlEditSession`, `omlMerge` nem `omlReset`.
- Se o MCP `servicestudio` não estiver conectado, pare. Não contorne por outra via.
- **Nenhuma escrita antes do plano aprovado.** O ok deve cobrir: ambiente, apps/módulos do
  escopo, inclusão ou não do SandBox, máximo de rodadas e que a ação fará refresh e/ou
  publish. O ok vale só para essa execução e não é persistido. Qualquer módulo fora do
  escopo aprovado exige nova confirmação. Nunca peça autorização para Produção.

## 2. Diagnóstico — somente leitura

1. **Manifesto de escopo.** Peça/confirme as aplicações ou módulos que compõem a solução.
   Para cada aplicação, use `searchApps` com `application` e o `environment` confirmado.
   Todos os módulos da aplicação entram, inclusive os de Foundation, Sandbox e BDD.
   Quando `hasMore` for verdadeiro, não pagine: use os nomes de aplicação indicados em
   `message` e repita a busca por aplicação. Se sobrar lacuna, pare e peça a lista.
   Guarde nome, key, aplicação e moduleType num arquivo de trabalho da sessão. Reconcile
   o manifesto com os nomes de módulos do Service Center; diferença não explicada = pare.
2. **Baseline do Service Center.** Na lista de módulos, leia todas as páginas do escopo e
   extraia apenas as linhas do grid de resultados. Não descarte itens por posição nem
   confie em “Recent Items”. Confira a contagem contra o manifesto. Registre o texto/ID
   bruto de cada warning/erro e classifique em:
   - **erro** — bloqueia a execução;
   - **dependência** — exige ação (ex.: outdated dependencies; Outdated Consumer /
     Producer; Potential/Incompatible Consumer);
   - **outro** — apenas registra; não é alvo desta skill.
   Warning desconhecido ou ambíguo: consulte a documentação oficial antes de classificá-lo.
3. **Grafo real.** Monte as relações produtor → consumidor a partir das referências
   efetivas dos módulos (Service Center/OML). Não deduza ordem pelo sufixo do nome nem por
   camadas fixas. Faça ordenação topológica e detecte ciclos. **Há ciclo? Pare e reporte
   como defeito arquitetural**; OutSystems não recomenda referências circulares entre
   módulos. O laço de publicação não é mecanismo para contornar ciclo. Se não houver dados
   suficientes para montar o grafo, pare e peça confirmação em vez de inventar ordem.
4. **Decisão por warning**, conforme a orientação oficial:
   - **Outdated Consumer** compatível: republicar o consumidor; refresh não é automático.
     Para o texto genérico de outdated dependencies, comece pela ação menos invasiva
     (publish sem refresh) e só faça refresh quando a mensagem/doc indicar mudança de
     assinatura/incompatibilidade.
   - **Potential Incompatible Consumer**: publique para validar. Se a incompatibilidade se
     confirmar, requer refresh e adaptação de lógica — pare e entregue ao desenvolvedor.
   - **Incompatible Consumer**: refresh + adaptação de lógica. Fora do escopo: pare e
     reporte o handoff, sem tentar corrigir automaticamente.
   - **Outdated Producer**: atualize/republice o produtor indicado antes; depois retente o
     consumidor. Inclua esse produtor no plano mesmo que não estivesse na lista inicial,
     desde que esteja no escopo aprovado.
   - **Outro warning**: registre; não faça refresh/publish para “zerar” warnings que não
     sejam de dependência.
   Não faça refresh preventivo em Foundation fora da lista; atue só nos módulos afetados.
5. **Plano para aprovação.** Mostre ambiente, fonte do escopo, apps e módulos, contagem
   inicial por categoria de warning, ordem calculada, ciclos (se houver), se o SandBox
   está incluído, o máximo de rodadas (sugira 3) e módulos que exigirão desenvolvedor.
   Só depois pergunte se pode executar refresh/publish. Antes de começar, peça confirmação
   explícita de que **não há sessão de edição OML aberta** (inclusive de outro agente) e
   de que o usuário permitiu “automatic merge and publish” no diálogo do MCP Server.
   Se não for possível confirmar que não há edit session aberta, não execute refresh (ele
   descarta edições não mescladas); não chame `startOmlEditSession` para testar.

## 3. Execução

Abra um registro JSONL no diretório de trabalho da sessão (nome com data/hora UTC obtida
do sistema), sem tokens/segredos. Registre por módulo: ambiente, name, key, app, tabId,
warning inicial, ação, resultado do refresh, `published`, `status`, `reason`, warnings,
tentativa e timestamps.

- Trabalhe em ordem topológica, com no máximo 4 abas próprias abertas por vez. Use
  `openModule` com a key e o `environment`; trate `opening` repetindo com a mesma key até
  `opened`/já aberto. Use o `tabId` devolvido em todas as chamadas ao módulo. Se
  `alreadyOpen`, só use a aba após o usuário confirmar que pode e que não há alterações ou
  edição pendente; ela nunca será fechada pela skill.
- **Um `omlPublish` por vez.** Antes de qualquer refresh, confirme novamente que não há
  edit session aberta. Em refresh, leia `hasErrors`, `hasWarnings` e `message`: se
  `hasErrors` for verdadeiro, não publique, deixe a aba aberta, registre e pare. Se houver
  warnings, registre.
- Só considere êxito quando `published === true` **e** `status === "success"`. Em
  `status: "blocked"`, erro de token/permissão, erro de validação ou qualquer falha:
  registre `reason`, deixe a aba aberta para inspeção e pare; não tente de novo sem ordem.
  Não conclua sucesso confiando só em `messages`.
- Ao publicar um produtor, warnings “Outdated Consumer” gerados para consumidores são
  esperados: registre-os para a próxima rodada. Se aparecer “Outdated Producer”, o
  produtor indicado deve ser resolvido primeiro; não insista no consumidor.
- Só feche aba aberta por este token (`opened`), depois do êxito. `alreadyOpen` nunca é
  fechada. Trate `closing` repetindo a chamada com o mesmo `eSpaceName`; em `notClosed`,
  siga a mensagem e não insista. Não feche aba do usuário nem a última janela sem
  perguntar. Em falha após refresh, não feche a aba: preserve o estado para o usuário.

## 4. Verificação e critérios de parada

Após cada lote/rodada, recarregue a lista do Service Center e aguarde-a estabilizar antes
de decidir (limite de recargas; se não estabilizar, pare e reporte). Compare com o baseline
classificado; não use “No Modules to show” como único critério, pois outros warnings podem
existir. Reprocesse somente módulos com warnings de dependência ainda pendentes.

Pare com sucesso quando houver **zero erros e zero warnings de dependência no escopo
aprovado**. Pare sem sucesso (e reporte) quando ocorrer: erro ou warning desconhecido,
`blocked`/token/permissão, ciclo detectado, falha de abertura/publicação, necessidade de
adaptar lógica, limite de rodadas, ou quando o conjunto de warnings de dependência não
diminuir em relação à rodada anterior. Não acompanhe warnings de outras categorias.
Por padrão, no máximo 3 rodadas (o usuário pode aprovar outro limite no plano); nenhum
módulo é publicado mais de uma vez por rodada.

## 5. Resumo final

Informe: ambiente; origem/data do escopo; antes/depois dos warnings por categoria;
quantos foram publicados e quantos tiveram refresh efetivo; republicações por rodada;
módulos não resolvidos e motivo (incluindo handoff de lógica); warnings que não eram de
dependência e permanecem; ciclos ou divergências; abas fechadas; caminho do registro
JSONL. Se o critério de sucesso não foi atingido, diga isso diretamente. Lembre o usuário
de fechar apenas a aba do Service Center que a própria skill abriu; nunca feche a aba dele.

## 6. Consulta oficial e fallback documental

Para confirmar uma regra, mensagem ou boa prática, consulte a documentação oficial. Se
houver uma camada de RAG local disponível, use-a primeiro (O11/ODC conforme o caso); se
ela estiver ausente ou falhar, use o fallback por repositórios oficiais incluído nesta
skill:

```bash
python3 <diretório-da-skill-os-solution>/scripts/docs_fallback.py \
  "outdated dependencies" --edition 11 --limit 5
```

O script usa `gh search code` em `OutSystems/docs-product` (O11) ou `OutSystems/docs-odc`
(ODC) e devolve permalinks com o commit. Use termos em inglês. Nunca cite ODC como regra de
O11. Se o script não existir, `gh`/autenticação/rede estiverem indisponíveis, use a busca
web do agente restrita a `site:success.outsystems.com/documentation/11` e
`site:github.com/OutSystems/docs-product`; abra e confira a página. Cite a URL oficial ou
`repositório/path#heading` (de preferência pelo permalink do commit). Se não encontrar,
diga “não encontrado na documentação oficial”; não invente `guid`/heading.
