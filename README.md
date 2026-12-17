# os-solution

Uma skill para agentes de IA (Claude Code, Orca e compatíveis) que ajuda a diagnosticar e
corrigir warnings de dependências desatualizadas em módulos OutSystems 11, usando o MCP
do Service Studio.

> Contribuição independente. Não é afiliada nem endossada pela OutSystems.

Repositório: <https://github.com/francieloliveira/outsystems-solution-skill>

Publicação no LinkedIn: <https://lnkd.in/p/dNPHDgP9>

![Card da os-solution: Dependências em ordem. Publicação sob controle.](assets/os-solution-linkedin.png)

## O que a skill faz

- começa sempre em modo somente leitura;
- exige ambiente e escopo explicitamente aprovados;
- bloqueia QA/Produção e deixa a promoção para o LifeTime;
- monta a ordem real de dependências e interrompe diante de ciclos;
- usa `omlRefreshReferences` e `omlPublish` somente depois do plano aprovado;
- não edita lógica nem usa `applyModelApiCode`;
- tem critérios explícitos de parada, limite de rodadas e registro de auditoria;
- oferece fallback para consulta à documentação oficial da OutSystems por repositórios no
  GitHub ou pela web.

Leia o [SKILL.md](SKILL.md) para o procedimento completo.

## Requisitos

- OutSystems 11 e Service Studio com o servidor MCP em processo habilitado;
- ferramentas de escrita `omlRefreshReferences` e `omlPublish` disponíveis e permissão
  para publicar concedida pelo usuário;
- um agente com suporte a skills.

Para o fallback documental por repositórios oficiais, também é necessário:

- [GitHub CLI](https://cli.github.com/) (`gh`) autenticado;
- acesso à rede.

Se `gh` não estiver disponível, use a busca web do agente restrita à documentação
oficial da OutSystems.

## Instalação

### Claude Code

Copie este diretório para a pasta de skills e reinicie a sessão ou abra uma nova conversa:

```bash
mkdir -p ~/.claude/skills
cp -R /caminho/para/os-solution ~/.claude/skills/os-solution
```

### Orca

Use a pasta de skills do perfil Orca. Em instalações que compartilham as skills do
Claude, um link simbólico para o mesmo diretório também funciona.

Abra uma nova sessão depois de instalar.

## Exemplo de uso

```text
Use a skill os-solution para diagnosticar os warnings de dependências desatualizadas
da solução. Comece apenas pelo diagnóstico e me mostre o plano antes de publicar.
```

## Fallback de documentação oficial

```bash
python3 scripts/docs_fallback.py "outdated dependencies" --edition 11 --limit 5
```

Opções principais:

- `--edition 11` usa `OutSystems/docs-product`;
- `--edition odc` usa `OutSystems/docs-odc`;
- `--edition all` consulta os dois repositórios;
- `--include-support` também consulta `OutSystems/docs-support`;
- `--json` retorna os resultados de forma estruturada.

O resultado inclui permalink do commit, arquivo, heading, linha e trecho. A busca é
lexical e serve como fallback: confira o documento antes de citar.

## Estrutura

```text
.
├── SKILL.md
├── README.md
├── LINKEDIN.md
└── scripts/
    └── docs_fallback.py
```

## Licença

Escolha e adicione uma licença antes de publicar o repositório. Opções comuns para este
tipo de material incluem MIT ou Apache-2.0; a escolha deve considerar as políticas da sua
organização.
